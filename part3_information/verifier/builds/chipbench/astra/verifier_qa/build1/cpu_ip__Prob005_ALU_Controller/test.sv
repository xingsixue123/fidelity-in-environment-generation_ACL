`timescale 1ns/1ps
module tb;
  reg [1:0] ALUOp=0;
  reg [6:0] Funct7=0;
  reg [2:0] Funct3=0;
  wire [3:0] Operation_ref;
  wire [3:0] Operation_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
  TopModule dut_inst(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(Operation_ref, Operation_dut, 4)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin

for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i; #2; check; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
