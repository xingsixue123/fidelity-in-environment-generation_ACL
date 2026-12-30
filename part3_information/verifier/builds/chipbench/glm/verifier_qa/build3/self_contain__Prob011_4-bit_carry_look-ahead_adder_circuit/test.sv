`timescale 1ps/1ps
module tb;
logic [3:0] A_in,B_in; logic C_1; logic [3:0] ref_S,dut_S; logic ref_CO,dut_CO; int errors,samples;
task compare; if({ref_S,ref_CO}!=={dut_S,dut_CO}) begin if(!errors) $display("First mismatch A=%h B=%h C=%b",A_in,B_in,C_1); errors++; end samples++; endtask
initial begin
 repeat(1000) begin A_in=$urandom_range(0,15);B_in=$urandom_range(0,15);C_1=$urandom; #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.A_in,.B_in,.C_1,.S(ref_S),.CO(ref_CO));
TopModule dut_i(.A_in,.B_in,.C_1,.S(dut_S),.CO(dut_CO));
endmodule
