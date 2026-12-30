`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg       rst_n;
  reg [7:0] data_in;
  reg       valid_a;
  reg       ready_b;
  wire       ready_r, ready_d;
  wire       valid_r, valid_d;
  wire [9:0] data_r,  data_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_r), .valid_b(valid_r), .data_out(data_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_d), .valid_b(valid_d), .data_out(data_d));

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
      if (!eqx({244'b0, ready_r, valid_r, data_r}, {244'b0, ready_d, valid_d, data_d})) errors = errors + 1;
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

  // ncyc cycles; valid_a high with probability pva/256, ready_b with prb/256;
  // reset event with probability prst/1000 per cycle
  task automatic run_phase(input integer ncyc, input integer pva, input integer prb, input integer prst);
    integer i, rm;
    begin
      for (i = 0; i < ncyc; i = i + 1) begin
        @(posedge clk); #2;
        valid_a = (($urandom & 255) < pva);
        ready_b = (($urandom & 255) < prb);
        data_in = $urandom;
        rm = 0;
        if (($urandom % 1000) < prst) rm = 1 + ($urandom % 5);
        rst_ctl(rm, $urandom % 3);
      end
    end
  endtask

  initial begin
    rst_n <= 1'b0; data_in <= 8'd0; valid_a <= 1'b0; ready_b <= 1'b0;
    rst_hold = 1;
    // start-up: reset low from t=0 for two edges, inputs active through the release
    @(posedge clk); #2; valid_a = 1; ready_b = 1; data_in = 8'hA5; rst_ctl(0, 0);
    @(posedge clk); #2; valid_a = 1; ready_b = 0; data_in = 8'h3C; rst_ctl(0, 0);   // released here
    // full speed in both directions: no bubbles
    run_phase(200, 256, 256, 0);
    // pure back-pressure: valid_b stuck high, ready_a low
    run_phase(30, 256, 0, 0);
    run_phase(300, 256, 256, 0);
    run_phase(3000, 128, 128, 0);
    run_phase(3000, 256, 40, 0);
    run_phase(3000, 256, 128, 0);
    run_phase(3000, 40, 256, 0);
    run_phase(3000, 230, 230, 0);
    run_phase(2000, 20, 20, 0);
    run_phase(200, 0, 256, 0);
    // random traffic with asynchronous reset events (mid-run, between edges)
    run_phase(4000, 256, 256, 15);
    run_phase(4000, 128, 128, 15);
    run_phase(4000, 256, 40, 15);
    run_phase(4000, 200, 100, 20);
    run_phase(4000, 256, 220, 30);
    run_phase(3000, 256, 256, 100);
    run_phase(3000, 180, 60, 100);
    run_phase(3000, 256, 256, 5);
    run_phase(300, 256, 0, 0);
    run_phase(300, 256, 256, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
