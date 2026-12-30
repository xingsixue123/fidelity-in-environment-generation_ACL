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

reg clk_fast = 0;
reg clk_slow = 0;
always #5 clk_fast = ~clk_fast;
always #50 clk_slow = ~clk_slow;
initial begin
    #50000 $finish;
end
reg rst_n,data_in;wire data_out_ref,data_out_dut;RefModule r(.*,.data_out(data_out_ref));TopModule d(.*,.data_out(data_out_dut));integer i;
initial begin rst_n=0;data_in=0;#1;`CHECK(data_out)repeat(2)@(posedge clk_fast);#1 rst_n=1;
for(i=0;i<600;i=i+1)begin @(negedge clk_fast);data_in=(i%37)==0;if(i==300)rst_n=0;else if(i==302)rst_n=1;end end
always @(posedge clk_fast or posedge clk_slow)begin #1;`CHECK(data_out)end initial begin #7000;$finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
