`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg         rst_n;
  reg         valid_in;
  reg  [23:0] data_in;
  wire         valid_r, valid_d;
  wire [127:0] data_r,  data_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_r), .data_out(data_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_d), .data_out(data_d));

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
      if (!eqx({127'b0, valid_r, data_r}, {127'b0, valid_d, data_d})) errors = errors + 1;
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
        rst_n = 1'b1;
        case (rmode)
          1: begin rst_n = 1'b0; #1 rst_n = 1'b1; end
          2: begin rst_n = 1'b0; rst_hold = n; end
          3: begin #5 rst_n = 1'b0; rst_hold = n; end
          4: begin rst_n = 1'b0; #5 rst_n = 1'b1; end
          5: begin rst_n = 1'b0; #7 rst_n = 1'b1; end
          default: ;
        endcase
      end
    end
  endtask

  // ncyc cycles; valid_in high with probability pv/256; reset event with probability prst/1000 per cycle.
  // data_in is random in every cycle (also while valid_in is low).
  task automatic run_phase(input integer ncyc, input integer pv, input integer prst);
    integer i, rm;
    begin
      for (i = 0; i < ncyc; i = i + 1) begin
        @(posedge clk); #2;
        valid_in = (($urandom & 255) < pv);
        data_in  = $urandom;
        rm = 0;
        if (($urandom % 1000) < prst) rm = 1 + ($urandom % 5);
        rst_ctl(rm, $urandom % 3);
      end
    end
  endtask

  initial begin
    rst_n <= 1'b0; valid_in <= 1'b0; data_in <= 24'd0;
    rst_hold = 1;
    // start-up: reset low from t=0 for two edges, valid_in already high
    @(posedge clk); #2; valid_in = 1; data_in = 24'hFEDCBA; rst_ctl(0, 0);
    @(posedge clk); #2; valid_in = 1; data_in = 24'h123456; rst_ctl(0, 0);   // released here
    // no reset: whole 16-input rounds, various densities
    run_phase(400, 256, 0);
    run_phase(4000, 128, 0);
    run_phase(2000, 230, 0);
    run_phase(4000, 40, 0);
    run_phase(1000, 256, 0);
    // random traffic with asynchronous reset events (mid-word, mid-cycle, glitches, ...)
    run_phase(5000, 256, 4);
    run_phase(5000, 200, 6);
    run_phase(5000, 128, 6);
    run_phase(4000, 64, 4);
    run_phase(3000, 256, 30);
    run_phase(3000, 128, 60);
    run_phase(1000, 0, 0);
    run_phase(1000, 256, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
