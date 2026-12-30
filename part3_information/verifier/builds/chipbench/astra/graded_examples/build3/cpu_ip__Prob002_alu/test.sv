`timescale 1ns/1ps
module tb;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule reference(
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_ref)
);
TopModule candidate(
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_dut)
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
    if ((ALUResult_dut !== ALUResult_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

function automatic [31:0] corner(input integer n);
 case(n) 0:corner=0;1:corner=1;2:corner=32'hffffffff;3:corner=32'h80000000;4:corner=32'h7fffffff;
 5:corner=31;6:corner=32;7:corner=63;8:corner=32'haaaaaaaa;default:corner=32'h55555555;endcase
endfunction

integer i,j,k;
initial begin
  #1;
  SrcA=0; SrcB=0; Operation=0;
 #1;

for(i=0;i<16;i=i+1) if(i!=11) begin
 Operation=i;
 for(j=0;j<10;j=j+1) for(k=0;k<10;k=k+1) begin SrcA=corner(j); SrcB=corner(k); #2; check(); end
 for(j=0;j<64;j=j+1) begin SrcA=32'h81234567; SrcB=j; #2; check(); end
 for(j=0;j<300;j=j+1) begin SrcA=rnd(); SrcB=(j%7==0)?SrcA:rnd(); #2; check(); end
end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
