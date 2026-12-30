`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [1:0] wave_choice; wire [4:0] w1,w2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(w1));
    TopModule d(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(w2));
    always @(posedge clk) begin #1; samples=samples+1; if(w1!==w2) begin errors=errors+1; if(errors<5) $display("bad t=%0t ch=%b ref=%0d dut=%0d",$time,wave_choice,w1,w2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(w1!==w2) errors=errors+1; end
    initial begin
        rst_n=0; wave_choice=0; repeat(3) @(negedge clk); rst_n=1;
        repeat(45) @(negedge clk);
        for(i=0;i<4;i=i+1) begin @(negedge clk); wave_choice=i[1:0]; repeat(28) @(negedge clk); end
        for(i=0;i<200;i=i+1) begin @(negedge clk); wave_choice=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
