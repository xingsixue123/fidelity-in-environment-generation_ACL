`timescale 1ps/1ps
module tb;
logic [7:0] in_A,in_B; logic [1:0] in_operation; logic [7:0] ref_out_c,dut_out_c;
int errors,samples;
task compare; if(ref_out_c!==dut_out_c) begin if(!errors) $display("First mismatch op=%b A=%h B=%h",in_operation,in_A,in_B); errors++; end samples++; endtask
initial begin
 repeat(4000) begin in_A=$urandom; in_B=$urandom; in_operation=$urandom_range(0,3); #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.in_A,.in_B,.in_operation,.out_c(ref_out_c));
TopModule dut_i(.in_A,.in_B,.in_operation,.out_c(dut_out_c));
endmodule
