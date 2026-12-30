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
reg rst_n,data;wire match_ref,not_match_ref,match_dut,not_match_dut;RefModule r(.*,.match(match_ref),.not_match(not_match_ref));TopModule d(.*,.match(match_dut),.not_match(not_match_dut));integer i;reg[5:0]word;
initial begin rst_n=0;data=0;#1;`CHECK(match)`CHECK(not_match)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<1000;i=i+1)begin @(negedge clk);case((i/6)%4)0:word=6'b011100;1:word=6'b111100;2:word=6'b011101;default:word=$urandom;endcase data=word[5-(i%6)];if(i==300)rst_n=0;else if(i==301)rst_n=1;@(posedge clk);#1;`CHECK(match)`CHECK(not_match)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
