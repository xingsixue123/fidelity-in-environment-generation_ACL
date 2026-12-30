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
reg rst_n;reg[7:0]a,b,c;wire[7:0]d_ref,d_dut;RefModule r(.*,.d(d_ref));TopModule u(.*,.d(d_dut));integer i;
initial begin rst_n=0;a=0;b=0;c=0;#2;`CHECK(d)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<600;i=i+1)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;if(i==100)rst_n=0;else if(i==101)rst_n=1;@(posedge clk);#1;`CHECK(d)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
