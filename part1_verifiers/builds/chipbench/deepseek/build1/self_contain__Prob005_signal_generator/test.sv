`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [1:0] wave_choice; wire [4:0] wave_r,wave_d;
    wire [4:0] all_r=wave_r, all_d=wave_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b ch=%b ref=%0d dut=%0d",$time,rst_n,wave_choice,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;wave_choice=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(80) @(negedge clk);           // square
        @(negedge clk); wave_choice=1;       // switch to saw
        repeat(80) @(negedge clk);
        @(negedge clk); wave_choice=2;       // switch to triangle
        repeat(100) @(negedge clk);
        @(negedge clk); wave_choice=0;       // back to square
        repeat(70) @(negedge clk);
        @(negedge clk); wave_choice=1;
        repeat(50) @(negedge clk);
        @(negedge clk); wave_choice=2;
        repeat(50) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<800;i=i+1) begin @(negedge clk); wave_choice=$urandom%4; if(i%200==0) rst_n=($urandom%10==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
