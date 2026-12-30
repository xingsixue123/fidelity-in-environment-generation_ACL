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
reg clk_in=0,rst;always #5 clk_in=~clk_in;wire clk_out7_ref,clk_out7_dut;RefModule r(.*,.clk_out7(clk_out7_ref));TopModule d(.*,.clk_out7(clk_out7_dut));integer i;
initial begin rst=0;#1;`CHECK(clk_out7)repeat(2)@(posedge clk_in);#1 rst=1;for(i=0;i<400;i=i+1)begin @(posedge clk_in or negedge clk_in);#1;`CHECK(clk_out7)if(i==100)rst=0;else if(i==102)rst=1;end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
