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
reg rst_n;reg[1:0]wave_choice;wire[4:0]wave_ref,wave_dut;RefModule r(.*,.wave(wave_ref));TopModule d(.*,.wave(wave_dut));integer i;
initial begin rst_n=0;wave_choice=0;#1;`CHECK(wave)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<1200;i=i+1)begin @(negedge clk);if(i<45)wave_choice=0;else if(i<90)wave_choice=1;else if(i<150)wave_choice=2;else if(i<190)wave_choice=0;else wave_choice=$urandom_range(0,2);if(i==500)rst_n=0;else if(i==501)rst_n=1;@(posedge clk);#1;`CHECK(wave)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
