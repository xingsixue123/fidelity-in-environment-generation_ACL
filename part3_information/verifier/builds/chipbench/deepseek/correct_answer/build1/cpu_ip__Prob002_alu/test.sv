`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_ref;
  wire [31:0] ALUResult_dut;
    integer op, k;
    reg [31:0] av [0:9];
    reg [31:0] bv [0:9];
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (ALUResult_ref !== ALUResult_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
  TopModule dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
  initial begin
    SrcA = 32'd0;
    SrcB = 32'd0;
    Operation = 4'd0;
      av[0]=32'h00000000; bv[0]=32'h00000000;
      av[1]=32'h00000001; bv[1]=32'h00000001;
      av[2]=32'h7fffffff; bv[2]=32'h00000001;
      av[3]=32'h80000000; bv[3]=32'hffffffff;
      av[4]=32'hffffffff; bv[4]=32'h00000001;
      av[5]=32'h55555555; bv[5]=32'haaaaaaaa;
      av[6]=32'h12345678; bv[6]=32'h0000001f;
      av[7]=32'hdeadbeef; bv[7]=32'h00000020;
      av[8]=32'hfffffff0; bv[8]=32'h00000004;
      av[9]=32'h0000ffff; bv[9]=32'h00010000;
    for (op=0; op<16; op=op+1) begin
      Operation = op[3:0];
      for (k=0; k<10; k=k+1) begin
        SrcA = av[k]; SrcB = bv[k]; #1 check;
      end
      for (k=0; k<12; k=k+1) begin
        SrcA = $urandom; SrcB = $urandom; #1 check;
      end
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
