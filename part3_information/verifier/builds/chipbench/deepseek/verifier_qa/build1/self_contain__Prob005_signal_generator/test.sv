`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [1:0] choice; wire [4:0] wr,wd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(choice),.wave(wr));
    TopModule d(.clk(clk),.rst_n(rst_n),.wave_choice(choice),.wave(wd));
    task chk; begin samples=samples+1; if(wr !== (wr ^ wd ^ wr)) begin if(errors==0) $display("First mismatch at %0t ref=%0d dut=%0d",$time,wr,wd); errors=errors+1; end end endtask
    always @(posedge clk) #1 chk;
    initial begin
        rst_n=0; choice=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        // square from reset; select triangle while wave is 20
        while (wr !== 5'd20) @(negedge clk);
        choice=2;
        // triangle continues downward; select sawtooth at an intermediate value 10
        while (wr !== 5'd10) @(negedge clk);
        choice=1;
        // sawtooth continues from 10; select square at 20
        while (wr !== 5'd20) @(negedge clk);
        choice=0;
        // square selected at 20; wait through a zero phase and to the next non-zero value
        while (wr !== 5'd0) @(negedge clk);
        while (wr === 5'd0) @(negedge clk);
        rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1; choice=2;
        for(i=0;i<30;i=i+1) @(negedge clk);
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
