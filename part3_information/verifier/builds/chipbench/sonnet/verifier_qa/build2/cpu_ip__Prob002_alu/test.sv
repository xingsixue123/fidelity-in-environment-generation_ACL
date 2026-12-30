`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_r;
  wire [31:0] ALUResult_d;

  RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_r));
  TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [31:0] vr_raw = {ALUResult_r};
  wire [31:0] vd = {ALUResult_d};
  wire [31:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({224'b0, vr}, {224'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    SrcA <= 0; SrcB <= 0; Operation <= 0;
    @(posedge clk); #2;

    begin : main
      reg [31:0] sp [0:15];
      reg [3:0] op;
      reg [31:0] a, b;
      integer ia, ib, io;
      sp[0]=32'h0; sp[1]=32'h1; sp[2]=32'h2; sp[3]=32'h1f; sp[4]=32'h20; sp[5]=32'h7fffffff; sp[6]=32'h80000000; sp[7]=32'hffffffff;
      sp[8]=32'h0000ffff; sp[9]=32'hffff0000; sp[10]=32'h55555555; sp[11]=32'haaaaaaaa; sp[12]=32'h80000001; sp[13]=32'h7ffffffe; sp[14]=32'hfffffffe; sp[15]=32'h12345678;
      // special x special x every operation (1011 is never applied)
      for (io = 0; io < 16; io = io + 1) if (io != 11)
        for (ia = 0; ia < 16; ia = ia + 1)
          for (ib = 0; ib < 16; ib = ib + 1) begin
            Operation = io[3:0]; SrcA = sp[ia]; SrcB = sp[ib]; @(posedge clk); #2;
          end
      // shift amounts 0..31 with random upper bits of SrcB and random A, for all ops
      for (io = 0; io < 16; io = io + 1) if (io != 11)
        for (k = 0; k < 64; k = k + 1) begin
          Operation = io[3:0]; SrcA = $urandom; SrcB = {$urandom} ; SrcB[4:0] = k[4:0]; if (k >= 32) SrcB[31:5] = 27'h7ffffff; @(posedge clk); #2;
        end
      // random, with correlated operands
      for (n = 0; n < 12000; n = n + 1) begin
        op = $urandom; if (op == 4'b1011) op = 4'b0010;
        a = $urandom; b = $urandom;
        case ($urandom % 8)
          0: b = a;
          1: b = a + 1;
          2: b = a - 1;
          3: b = {a[31], b[30:0]};
          4: b = ~a;
          5: begin a = {$urandom} & 32'h0000000f; b = {$urandom} & 32'h0000000f; end
          default: ;
        endcase
        Operation = op; SrcA = a; SrcB = b; @(posedge clk); #2;
      end
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
