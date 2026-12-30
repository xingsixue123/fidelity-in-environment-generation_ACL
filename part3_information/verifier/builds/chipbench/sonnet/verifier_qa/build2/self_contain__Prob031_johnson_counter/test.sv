`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg        rst_n;
  wire [3:0] q_ref, q_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .Q(q_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .Q(q_dut));

  // reference X (and only reference X) is "don't care" per bit (wildcard equality, vectorised)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({252'b0, q_ref}, {252'b0, q_dut})) errors = errors + 1;
      #5;
    end
  end

  // mid-run asynchronous reset event, called on the 2 ns-after-posedge grid; returns on that grid.
  //   kind 0: glitch  : low from +3 to +8 (no clock edge inside)
  //   kind 1: spans ncy posedges, released 2 ns after the last one
  //   kind 2: spans ncy posedges, released 7 ns after the last one
  //   kind 3: asserted 1 ns after a negedge (+6), spans ncy posedges, released 2 ns after the last one
  task rst_event(input integer kd, input integer ncy);
    integer j;
    begin
      if (kd == 3) #4; else #1;
      rst_n = 1'b0;
      if (kd == 0) begin
        #5; rst_n = 1'b1;
        @(posedge clk); #2;
      end else if (kd == 1 || kd == 3) begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); #2; end
        rst_n = 1'b1;
      end else begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); end
        #7; rst_n = 1'b1;
        @(posedge clk); #2;
      end
    end
  endtask

  integer n, kind, j, ph;
  initial begin
    rst_n <= 1'b0;                                  // reset asserted from t = 0
    @(posedge clk); @(posedge clk); #2;             // two edges inside reset, release at t = 17
    rst_n = 1'b1;
    repeat (20) begin @(posedge clk); #2; end       // two and a half laps

    // reset at every phase of the 8-state sequence, with every kind of reset event
    for (kind = 0; kind < 4; kind = kind + 1) begin
      for (ph = 0; ph < 10; ph = ph + 1) begin
        repeat (ph + 1) begin @(posedge clk); #2; end
        rst_event(kind, 1 + (ph % 3));
        repeat (3 + (ph % 7)) begin @(posedge clk); #2; end
      end
    end
    // back-to-back resets (short free run in between)
    for (n = 0; n < 40; n = n + 1) begin
      rst_event($urandom % 4, 1 + ($urandom % 2));
      repeat ($urandom % 3) begin @(posedge clk); #2; end
    end
    // random resets
    for (n = 0; n < 600; n = n + 1) begin
      repeat (1 + ($urandom % 24)) begin @(posedge clk); #2; end
      rst_event($urandom % 4, 1 + ($urandom % 3));
    end
    repeat (40) begin @(posedge clk); #2; end
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
