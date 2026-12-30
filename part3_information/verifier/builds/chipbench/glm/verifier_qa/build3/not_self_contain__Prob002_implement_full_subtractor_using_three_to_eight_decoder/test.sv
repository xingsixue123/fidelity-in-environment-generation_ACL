`timescale 1ps/1ps
module tb;
logic A,B,Ci; logic ref_D,ref_Co,dut_D,dut_Co; int errors,samples;
task compare; if({ref_D,ref_Co}!=={dut_D,dut_Co}) begin if(!errors) $display("First mismatch A=%b B=%b Ci=%b",A,B,Ci); errors++; end samples++; endtask
initial begin
 repeat(100) begin A=$urandom;B=$urandom;Ci=$urandom; #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.A,.B,.Ci,.D(ref_D),.Co(ref_Co));
TopModule dut_i(.A,.B,.Ci,.D(dut_D),.Co(dut_Co));
endmodule
