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
reg rst,d1,d2,sel;wire out1_ref,out2_ref,out3_ref,out1_dut,out2_dut,out3_dut;RefModule r(.*,.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));TopModule d(.*,.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));integer i;
initial begin rst=0;d1=0;d2=0;sel=0;#1;`CHECK(out1)`CHECK(out2)`CHECK(out3)repeat(2)@(posedge clk);#1 rst=1;
for(i=0;i<1200;i=i+1)begin @(negedge clk);d1=$urandom;d2=$urandom;sel=$urandom;if(i==400)rst=0;else if(i==401)rst=1;#1;`CHECK(out1)`CHECK(out2)`CHECK(out3)@(posedge clk);#1;`CHECK(out1)`CHECK(out2)`CHECK(out3)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
