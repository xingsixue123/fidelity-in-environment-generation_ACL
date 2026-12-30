`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg  rst;                                // active low
  reg  data;
  wire flag_r, flag_d;

  RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
  TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_d));

  // reference X/Z bits are wildcards; X/Z in the DUT where the reference has 0/1 mismatches
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, flag_r}, {255'b0, flag_d})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- reset driver
  // Called 2 ns after a posedge, after the other inputs have been set.
  //  rmode 0: no event            1: 1 ns glitch (+2..+3), no clock edge inside
  //        2: low from +2, spanning n+1 edges   3: low from +7 (after the negedge), spanning n+1 edges
  //        4: low +2..+7, no posedge inside      5: low +2..+9, released 1 ns before the next edge
  integer rst_hold = 0;
  task automatic rst_ctl(input integer rmode, input integer n);
    begin
      if (rst_hold > 0) rst_hold = rst_hold - 1;
      else begin
        rst = 1'b1;
        case (rmode)
          1: begin rst = 1'b0; #1 rst = 1'b1; end
          2: begin rst = 1'b0; rst_hold = n; end
          3: begin #5 rst = 1'b0; rst_hold = n; end
          4: begin rst = 1'b0; #5 rst = 1'b1; end
          5: begin rst = 1'b0; #7 rst = 1'b1; end
          default: ;
        endcase
      end
    end
  endtask

  // ---------------------------------------------------------------- bit source
  // bits are sent MSB first from pat[plen-1]; patterns around 1011 and its overlaps are mixed with random bits
  reg [15:0] pat = 16'd0;
  integer    plen = 0;
  integer    bias = 128;                   // probability of a 1 in random runs, /256
  reg [3:0]  hist = 4'd0;
  reg        det0 = 0, det1 = 0, det2 = 0; // 1011 completed by the bit of this / the previous / the pre-previous cycle

  task automatic refill;
    integer k, j;
    begin
      k = $urandom % 20;
      case (k)
        0, 1: begin pat = 16'b1011;       plen = 4;  end
        2:    begin pat = 16'b10110111;   plen = 8;  end
        3:    begin pat = 16'b1011011;    plen = 7;  end
        4:    begin pat = 16'b10101011;   plen = 8;  end
        5:    begin pat = 16'b101;        plen = 3;  end
        6:    begin pat = 16'b1010;       plen = 4;  end
        7:    begin pat = 16'b10111011;   plen = 8;  end
        8:    begin pat = 16'b10101;      plen = 5;  end
        9:    begin pat = 16'b1011011011; plen = 10; end
        10:   begin pat = 16'b1111;       plen = 4;  end
        11:   begin pat = 16'b11011;      plen = 5;  end
        12:   begin pat = 16'b1001;       plen = 4;  end
        13:   begin pat = 16'b101011;     plen = 6;  end
        14:   begin pat = 16'b10110;      plen = 5;  end
        default: begin
          plen = 1 + ($urandom % 6);
          pat  = 16'd0;
          for (j = 0; j < plen; j = j + 1) pat[j] = (($urandom & 255) < bias);
        end
      endcase
    end
  endtask

  // ncyc cycles of data bits; reset event with probability prst/1000 per cycle, and with
  // probability pdet/100 in the two cycles after a completed 1011 (state = accept / flag high)
  task automatic run_bits(input integer ncyc, input integer prst, input integer pdet);
    integer i, rm;
    reg b;
    begin
      for (i = 0; i < ncyc; i = i + 1) begin
        @(posedge clk); #2;
        if (plen == 0) refill;
        plen = plen - 1;
        b = pat[plen];
        data = b;
        det2 = det1; det1 = det0;
        det0 = ({hist[2:0], b} == 4'b1011);
        hist = {hist[2:0], b};
        rm = 0;
        if ((det1 || det2) && (($urandom % 100) < pdet)) rm = 1 + ($urandom % 5);
        else if (($urandom % 1000) < prst) rm = 1 + ($urandom % 5);
        if (rm != 0) hist = 4'd0;
        rst_ctl(rm, $urandom % 3);
      end
    end
  endtask

  initial begin
    rst <= 1'b0; data <= 1'b0;
    rst_hold = 1;
    // start-up: reset low from t=0 for two edges
    @(posedge clk); #2; data = 1; rst_ctl(0, 0);
    @(posedge clk); #2; data = 0; rst_ctl(0, 0);                      // released here
    // directed: bits start right after release
    pat = 16'b1011_0111_00; plen = 10; run_bits(10, 0, 0);
    pat = 16'b1011_1011_1011_0; plen = 13; run_bits(13, 0, 0);
    pat = 16'b1010_1011_0_1011; plen = 13; run_bits(13, 0, 0);
    pat = 16'b0000_0;           plen = 5;  run_bits(5, 0, 0);
    // random bits and patterns, no reset
    bias = 128; run_bits(3000, 0, 0);
    bias = 190; run_bits(1500, 0, 0);
    bias = 70;  run_bits(1500, 0, 0);
    // with asynchronous reset events, many of them right after a detection
    bias = 128; run_bits(4000, 20, 30);
    bias = 160; run_bits(4000, 40, 50);
    bias = 100; run_bits(3000, 10, 100);
    bias = 128; run_bits(3000, 100, 20);
    bias = 128; run_bits(3000, 3, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
