`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  // RFX_TOL_ACC1: 1 (default) = after a completed 1011 a '1' is only presented if the next two data bits are
  //                   forced to '0' (resynchronising every plausible FSM back to the idle state). This masks the one
  //                   situation the prompt leaves unspecified: how the accept state treats an immediately following '1'
  //                   (back-to-back "10111011"); a detector that falls back to "10" instead of "1" there is accepted.
  //               0 = strict: every occurrence of 1011 must be detected, also "10111011".
  localparam RFX_TOL_ACC1 = 1;

  reg rst  = 1'b1;
  reg data = 1'b0;
  reg [3:0] hist = 4'b0001;       // last four data bits seen while reset was high

  wire flag_r, flag_d;

  RefModule ref0 (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
  TopModule dut0 (.clk(clk), .rst(rst), .data(data), .flag(flag_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (flag_r !== flag_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst=%b data=%b : ref flag=%b dut flag=%b",
                     $time, ph, rst, data, flag_r, flag_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #0.5 check(0);
    #3.5 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus
  // the reset kind (sync/async) is not stated: reset is only changed at posedge+1, held for at
  // least two edges, and the compares between its assertion and the next clock edge are skipped.
  integer force0 = 0;             // number of upcoming bits that are forced to '0'
  task automatic put(input b);
    reg bb;
    begin
      @(posedge clk); #1;
      bb = b;
      if (RFX_TOL_ACC1) begin
        if (force0 > 0)           begin bb = 1'b0; force0 = force0 - 1; end
        else if (hist == 4'b1011) begin if (bb) force0 = 2; end
      end
      data = bb;
      hist = {hist[2:0], bb};
    end
  endtask

  task automatic bits(input [63:0] pat, input integer n);   // MSB-first, n bits
    integer i;
    begin for (i = n - 1; i >= 0; i = i - 1) put(pat[i]); end
  endtask

  task automatic rnd(input integer n, input integer dens);   // dens = % of ones
    integer i;
    begin for (i = 0; i < n; i = i + 1) put(($urandom % 100) < dens); end
  endtask

  // call at posedge+1; reset is held for n (>=2) clock edges, data keeps toggling randomly
  task automatic do_reset(input integer n);
    integer i;
    begin
      rst = 1'b0; chk_en = 1'b0;
      for (i = 0; i < n; i = i + 1) begin
        @(posedge clk);
        if (i == 0) begin #0.1; chk_en = 1'b1; #0.9; end else #1;
        data = $urandom;
        if (i == n - 1) begin rst = 1'b1; hist = {3'b000, data}; force0 = 0; end
      end
    end
  endtask

  // random stream with inserted copies of the pattern
  task automatic mixed(input integer n, input integer dens);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        case ($urandom % 12)
          0: bits(4'b1011, 4);
          1: bits(8'b10110111, 8);
          2: bits(8'b10110110, 8);
          3: bits(7'b1011011, 7);
          default: rnd(1 + $urandom % 6, dens);
        endcase
      end
    end
  endtask

  integer j, k;
  initial begin
    // initial reset, asserted before the first clock edge
    #1; rst = 1'b0;
    @(posedge clk); #0.1; chk_en = 1'b1; #0.9;     // the first edge has passed with reset low
    data = 1'b0;
    @(posedge clk); #1; data = 1'b1; rst = 1'b1;   // released after the 2nd edge
    // --- directed streams (each followed by zeros) ---
    bits(4'b1011, 4);             rnd(4, 0);
    bits(8'b10110111, 8);         rnd(4, 0);      // two overlapping matches
    bits(7'b1011011, 7);          rnd(4, 0);      // overlap on the last '1'
    bits(8'b10111001, 8);         rnd(4, 0);      // '1' after the match, then forced 00 (tolerant mode)
    bits(8'b10110110, 8);         rnd(4, 0);
    bits(12'b101101101101, 12);   rnd(4, 0);      // chain of overlapping matches
    bits(8'b10101011, 8);         rnd(4, 0);
    bits(6'b101011, 6);           rnd(4, 0);
    bits(5'b11011, 5);            rnd(4, 0);      // no match
    bits(8'b10010011, 8);         rnd(4, 0);
    bits(11'b10110110110, 11);    rnd(4, 0);
    bits(16'b1011_0110_1101_1011, 16); rnd(5, 0);
    rnd(20, 100); rnd(10, 0);                     // all ones / zeros
    bits(16'b1010_1010_1010_1010, 16); rnd(4, 0);
    bits(15'b101101011011010, 15); rnd(3, 0);

    // --- directed resets ---
    bits(3'b101, 3); do_reset(2); bits(3'b110, 3); rnd(6, 0);        // 101 | reset | 1 -> no match
    bits(2'b10, 2);  do_reset(3); bits(2'b11, 2); rnd(6, 0);         // 10 | reset | 11 -> no match
    bits(4'b1011, 4); do_reset(2); rnd(6, 0);                        // reset while accept state / flag pending
    bits(4'b1011, 4); put(1'b0); do_reset(2); rnd(6, 0);             // reset while flag is high
    bits(4'b1011, 4); put(1'b1); put(1'b0); do_reset(2); bits(2'b11, 2); rnd(6, 0);
    bits(3'b101, 3); do_reset(2); bits(4'b1011, 4); rnd(5, 0);        // match right after reset
    do_reset(2); bits(4'b1011, 4); rnd(5, 0);
    bits(5'b10110, 5); do_reset(4); bits(4'b1011, 4); bits(4'b1011, 4); rnd(5, 0);
    for (j = 0; j < 6; j = j + 1) begin                              // reset after every prefix length of 1011 0110
      bits(8'b10110110, j); do_reset(2); bits(8'b10110110, 8); rnd(4, 0);
    end
    for (j = 0; j < 9; j = j + 1) begin                              // reset after every prefix of 10110111
      bits(8'b10110111, j); do_reset(2); bits(8'b10110111, 8); rnd(4, 0);
    end

    // --- random streams, no resets ---
    rnd(3000, 50);
    rnd(2000, 70);
    rnd(2000, 30);
    rnd(1500, 85);
    mixed(500, 50);
    mixed(500, 30);
    // --- random streams with resets of random length at random points ---
    for (k = 0; k < 400; k = k + 1) begin
      case ($urandom % 4)
        0: mixed(1 + $urandom % 6, 50);
        1: rnd(1 + $urandom % 30, 50);
        2: rnd(1 + $urandom % 12, 70);
        default: rnd($urandom % 5, 50);
      endcase
      do_reset(2 + ($urandom % 4));
      if ($urandom % 2) rnd($urandom % 4, 50); else mixed(1, 50);
    end
    // reset right after each pattern phase
    for (k = 0; k < 400; k = k + 1) begin
      bits(4'b1011, 4);
      if ($urandom % 2) bits($urandom, $urandom % 4);
      do_reset(2);
    end
    mixed(500, 50);
    rnd(2000, 50);
    rnd(10, 0);
    #20;
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
