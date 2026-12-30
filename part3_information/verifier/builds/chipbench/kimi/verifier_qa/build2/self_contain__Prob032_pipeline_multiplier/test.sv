`timescale 1ps/1ps
module tb;


`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif

reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg rst_n;reg[3:0]mul_a,mul_b;wire[7:0]mul_out_ref,mul_out_dut;RefModule r(.*,.mul_out(mul_out_ref));TopModule d(.*,.mul_out(mul_out_dut));integer i;
initial begin rst_n=0;mul_a=0;mul_b=0;#1;`CHECK(mul_out)repeat(2)@(posedge clk);#1 rst_n=1;for(i=0;i<500;i=i+1)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;if(i==100)begin rst_n=0;mul_a=0;mul_b=0;end else if(i==102)rst_n=1;@(posedge clk);#1;`CHECK(mul_out)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
