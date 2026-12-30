`timescale 1ns/1ps
module tb;
reg [7:0] in_A = 0;
reg [7:0] in_B = 0;
reg [1:0] in_operation = 0;
wire [7:0] out_c_ref;
wire [7:0] out_c_dut;
RefModule oracle(
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_ref)
);
TopModule dut(
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_dut)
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
 if (out_c_dut !== out_c_ref) begin bad=1; if(errors<8) $display("out_c: expected %h got %h at %0t", out_c_ref,out_c_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; tick(); end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
