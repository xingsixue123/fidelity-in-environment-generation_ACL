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
reg rst_n,valid_in;reg[7:0]data_in;wire valid_out_ref,valid_out_dut;wire[15:0]data_out_ref,data_out_dut;
RefModule r(.*,.valid_out(valid_out_ref),.data_out(data_out_ref));TopModule d(.*,.valid_out(valid_out_dut),.data_out(data_out_dut));integer i;
initial begin rst_n=0;valid_in=0;data_in=0;#1;`CHECK(valid_out)`CHECK(data_out)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<900;i=i+1)begin @(negedge clk);valid_in=($urandom%4)!=0;data_in=$urandom;if(i==300)rst_n=0;else if(i==301)rst_n=1;@(posedge clk);#1;`CHECK(valid_out)`CHECK(data_out)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
