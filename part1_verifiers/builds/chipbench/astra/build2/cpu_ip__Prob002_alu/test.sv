`timescale 1ns/1ps
module tb;
reg [31:0] SrcA = 0;
reg [31:0] SrcB = 0;
reg [3:0] Operation = 0;
wire [31:0] ALUResult_ref;
wire [31:0] ALUResult_dut;
RefModule oracle(
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_ref)
);
TopModule dut(
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_dut)
);

integer errors=0, samples=0;
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if (ALUResult_dut !== ALUResult_ref) begin bad=1; if(errors<8) $display("ALUResult: expected %h got %h at %0t", ALUResult_ref,ALUResult_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<16;i=i+1) if(i!=11) begin
 Operation=i;
 for(j=0;j<10;j=j+1) for(k=0;k<10;k=k+1) begin SrcA=edgeval(j); SrcB=edgeval(k); tick(); end
 for(j=0;j<64;j=j+1) begin SrcA=32'h80000001; SrcB=j; tick(); end
 for(j=0;j<250;j=j+1) begin SrcA=rnd(); SrcB=(j%5==0)?SrcA:rnd(); tick(); end
end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
