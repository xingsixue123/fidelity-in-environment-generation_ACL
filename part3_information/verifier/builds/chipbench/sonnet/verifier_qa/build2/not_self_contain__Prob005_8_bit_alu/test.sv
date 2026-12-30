`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] out_c_r;
  wire [7:0] out_c_d;

  RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_r));
  TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [7:0] vr_raw = {out_c_r};
  wire [7:0] vd = {out_c_d};
  wire [7:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({248'b0, vr}, {248'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    in_A <= 0; in_B <= 0; in_operation <= 0;
    @(posedge clk); #2;

    begin : main
      reg [7:0] sp [0:9];
      integer ia, ib, io;
      sp[0]=8'h00; sp[1]=8'h01; sp[2]=8'h7f; sp[3]=8'h80; sp[4]=8'hfe; sp[5]=8'hff; sp[6]=8'h55; sp[7]=8'haa; sp[8]=8'h0f; sp[9]=8'hf0;
      for (io = 0; io < 4; io = io + 1)
        for (ia = 0; ia < 10; ia = ia + 1)
          for (ib = 0; ib < 10; ib = ib + 1) begin in_operation = io[1:0]; in_A = sp[ia]; in_B = sp[ib]; @(posedge clk); #2; end
      // A sweep (all 256 values) against several B values for every operation
      for (io = 0; io < 4; io = io + 1)
        for (ib = 0; ib < 5; ib = ib + 1)
          for (ia = 0; ia < 256; ia = ia + 1) begin
            in_operation = io[1:0]; in_A = ia[7:0];
            in_B = (ib == 0) ? 8'h00 : (ib == 1) ? 8'h01 : (ib == 2) ? 8'h80 : (ib == 3) ? 8'hff : 8'(ia * 37 + 11);
            @(posedge clk); #2;
          end
      // B sweep against several A values
      for (io = 0; io < 4; io = io + 1)
        for (ia = 0; ia < 4; ia = ia + 1)
          for (ib = 0; ib < 256; ib = ib + 1) begin
            in_operation = io[1:0]; in_B = ib[7:0]; in_A = (ia == 0) ? 8'h00 : (ia == 1) ? 8'hff : (ia == 2) ? 8'h5a : 8'(ib * 13 + 7);
            @(posedge clk); #2;
          end
      for (n = 0; n < 15000; n = n + 1) begin in_A = $urandom; in_B = $urandom; in_operation = $urandom; @(posedge clk); #2; end
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
