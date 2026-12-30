`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp;
reg [6:0] Funct7;
reg [2:0] Funct3;
wire [3:0] Operation_ref, Operation_dut;
RefModule reference(
    .ALUOp(ALUOp),
    .Funct7(Funct7),
    .Funct3(Funct3),
    .Operation(Operation_ref)
);
TopModule candidate(
    .ALUOp(ALUOp),
    .Funct7(Funct7),
    .Funct3(Funct3),
    .Operation(Operation_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((Operation_dut !== Operation_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  ALUOp=0; Funct7=0; Funct3=0;
 #1;

for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i; #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
