`timescale 1ns/1ps
module tb;
reg [7:0] A = 0;
wire [15:0] B_ref;
wire [15:0] B_dut;
RefModule oracle(
    .A(A),
    .B(B_ref)
);
TopModule dut(
    .A(A),
    .B(B_dut)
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
 if (B_dut !== B_ref) begin bad=1; if(errors<8) $display("B: expected %h got %h at %0t", B_ref,B_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<256;i=i+1) begin A=i; tick(); end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
