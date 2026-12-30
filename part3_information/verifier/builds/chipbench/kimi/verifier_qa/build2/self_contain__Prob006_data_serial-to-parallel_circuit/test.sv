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
reg rst_n,valid_a,data_a;wire ready_a_ref,valid_b_ref,ready_a_dut,valid_b_dut;wire[5:0]data_b_ref,data_b_dut;
RefModule r(.*,.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));TopModule d(.*,.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));integer i;
initial begin rst_n=0;valid_a=0;data_a=0;#1;`CHECK(ready_a)`CHECK(valid_b)`CHECK(data_b)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<900;i=i+1)begin @(negedge clk);valid_a=$urandom;data_a=$urandom;if(i==300)rst_n=0;else if(i==301)rst_n=1;@(posedge clk);#1;`CHECK(ready_a)`CHECK(valid_b)`CHECK(data_b)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
