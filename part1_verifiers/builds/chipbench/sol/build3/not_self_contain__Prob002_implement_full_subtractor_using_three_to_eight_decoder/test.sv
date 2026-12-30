`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg A=0;
reg B=0;
reg Ci=0;
wire D_r,D_d;
wire Co_r,Co_d;
RefModule ref_inst(.A(A),.B(B),.Ci(Ci),.D(D_r),.Co(Co_r));
TopModule dut_inst(.A(A),.B(B),.Ci(Ci),.D(D_d),.Co(Co_d));
task check; begin samples=samples+1; if((D_r !== D_d) || (Co_r !== Co_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob002_implement_full_subtractor_using_three_to_eight_decoder",$time);end end endtask
integer k; initial begin
A=0;
B=0;
Ci=0;
for(k=0;k<300;k=k+1) begin #5;
A=$random;
B=$random;
Ci=$random;
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
