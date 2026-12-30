`timescale 1ps/1ps
module tb;
logic [7:0] A; logic [15:0] ref_B,dut_B; int errors,samples;
task compare; if(ref_B!==dut_B) begin if(!errors) $display("First mismatch A=%h",A); errors++; end samples++; endtask
initial begin repeat(1000) begin A=$urandom; #1 compare; end $display("Mismatches: %0d in %0d samples",errors,samples); $finish; end
RefModule ref_i(.A,.B(ref_B)); TopModule dut_i(.A,.B(dut_B));
endmodule
