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
reg rst_n,set,boost;reg[9:0]money;wire[9:0]remain_ref,remain_dut;wire yellow_ref,red_ref,yellow_dut,red_dut;
RefModule r(.*,.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));TopModule d(.*,.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));integer i;
initial begin rst_n=0;money=0;set=0;boost=0;#1;`CHECK(remain)`CHECK(yellow)`CHECK(red)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<1500;i=i+1)begin @(negedge clk);set=($urandom%3)==0;money=$urandom;boost=$urandom;if(i==500)rst_n=0;else if(i==501)rst_n=1;@(posedge clk);#1;`CHECK(remain)`CHECK(yellow)`CHECK(red)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
