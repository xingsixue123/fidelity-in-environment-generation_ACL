`timescale 1ns/1ps
module tb;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] ref_Operation, dut_Operation;
  RefModule ref_u (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(ref_Operation));
  TopModule dut_u (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dut_Operation));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_Operation !== dut_Operation)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial ALUOp=0;
  initial Funct7=0;
  initial Funct3=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<4;i=i+1) begin ALUOp=i; #2; check; end
    for (i=0;i<8;i=i+1) begin Funct3=i; #2; check; end
    for (i=0;i<500;i=i+1) begin
      ALUOp=(i<96)?(i/24):$urandom;
      Funct7=(i<96)?((i%3==0)?0:((i%3==1)?32:127)):$urandom;
      Funct3=(i<96)?(i%8):$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
