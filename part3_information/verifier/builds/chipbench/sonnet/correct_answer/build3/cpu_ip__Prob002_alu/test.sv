`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [31:0] SrcA, SrcB;
  reg [3:0]  Operation;
  wire [31:0] r_res, d_res;

  RefModule rm (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r_res));
  TopModule dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(d_res));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      // Operation 4'b1011 is not defined by the prompt -> not compared
      if (chk_en && Operation !== 4'b1011) begin
        samples = samples + 1;
        if (r_res !== d_res) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, r_res, d_res);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [3:0] op, input [31:0] a, input [31:0] b);
    begin
      @(posedge clk); #1;
      Operation = op; SrcA = a; SrcB = b;
      chk_en = 1;
    end
  endtask

  reg [31:0] vals [0:39];
  initial begin
    vals[0]  = 32'h00000000; vals[1]  = 32'h00000001; vals[2]  = 32'h00000002; vals[3]  = 32'h00000003;
    vals[4]  = 32'h0000001F; vals[5]  = 32'h00000020; vals[6]  = 32'h0000007F; vals[7]  = 32'h000000FF;
    vals[8]  = 32'h00007FFF; vals[9]  = 32'h00008000; vals[10] = 32'h0000FFFF; vals[11] = 32'h00010000;
    vals[12] = 32'h7FFFFFFF; vals[13] = 32'h80000000; vals[14] = 32'h80000001; vals[15] = 32'hFFFFFFFF;
    vals[16] = 32'hFFFFFFFE; vals[17] = 32'hFFFFFFFD; vals[18] = 32'h7FFFFFFE; vals[19] = 32'h55555555;
    vals[20] = 32'hAAAAAAAA; vals[21] = 32'hFFFF0000; vals[22] = 32'h0000FFFF; vals[23] = 32'h12345678;
    vals[24] = 32'hDEADBEEF; vals[25] = 32'h0F0F0F0F; vals[26] = 32'hF0F0F0F0; vals[27] = 32'hFFFFFFE0;
    vals[28] = 32'h000000E1; vals[29] = 32'h80000020; vals[30] = 32'hFFFFFF1F; vals[31] = 32'hCAFEBABE;
    vals[32] = 32'h40000000; vals[33] = 32'hC0000000; vals[34] = 32'h00FF00FF; vals[35] = 32'hFF00FF00;
    vals[36] = 32'h00000004; vals[37] = 32'h00000010; vals[38] = 32'hFFFFFFF0; vals[39] = 32'h7FFF0000;
  end

  function [31:0] rnd_val(input integer kind);
    reg [31:0] r;
    begin
      r = $urandom;
      case (kind)
        0: rnd_val = r;
        1: rnd_val = {24'd0, r[7:0]};
        2: rnd_val = {24'hFFFFFF, r[7:0]};
        3: rnd_val = vals[$urandom % 40];
        4: rnd_val = r & $urandom;          // sparse
        5: rnd_val = r | $urandom;          // dense
        6: rnd_val = {r[31], 31'd0} | {31'd0, r[0]};
        7: rnd_val = 32'd1 << (r[4:0]);
        default: rnd_val = r;
      endcase
    end
  endfunction

  integer op, i, j, k, kind;
  reg [31:0] a, b;
  initial begin
    // 1) every operation x all pairs of corner values
    for (op = 0; op < 16; op = op + 1)
      for (i = 0; i < 40; i = i + 1)
        for (j = 0; j < 40; j = j + 1)
          apply(op[3:0], vals[i], vals[j]);
    // 2) shifts: all 32 shift amounts, upper bits of SrcB 0 / ones / random, various SrcA
    for (op = 4; op < 8; op = op + 1)
      for (i = 0; i < 40; i = i + 1)
        for (k = 0; k < 32; k = k + 1) begin
          apply(op[3:0], vals[i], {27'd0, k[4:0]});
          apply(op[3:0], vals[i], {27'h7FFFFFF, k[4:0]});
          apply(op[3:0], vals[i], {$urandom, 5'd0} | k[4:0]);
        end
    // 3) related operands (equal, +-1, complement, negation) for every op
    for (op = 0; op < 16; op = op + 1)
      for (i = 0; i < 300; i = i + 1) begin
        a = rnd_val(i % 8);
        apply(op[3:0], a, a);
        apply(op[3:0], a, a + 32'd1);
        apply(op[3:0], a, a - 32'd1);
        apply(op[3:0], a, ~a);
        apply(op[3:0], a, -a);
        apply(op[3:0], a, a ^ (32'd1 << ($urandom % 32)));
        apply(op[3:0], a + 32'd1, a);
        apply(op[3:0], a - 32'd1, a);
      end
    // 4) long random with mixed operand classes and ops, plus op changes with fixed operands
    for (i = 0; i < 40000; i = i + 1) begin
      a = rnd_val($urandom % 8);
      b = rnd_val($urandom % 8);
      apply($urandom, a, b);
    end
    for (i = 0; i < 3000; i = i + 1) begin
      a = rnd_val($urandom % 8);
      b = rnd_val($urandom % 8);
      for (op = 0; op < 16; op = op + 1) apply(op[3:0], a, b);
    end
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #200000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
