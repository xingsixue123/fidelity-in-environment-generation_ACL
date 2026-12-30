`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_a,ready_b; reg [7:0] data_in;
    wire ready_r,ready_d,validb_r,validb_d; wire [9:0] dout_r,dout_d;
    wire [11:0] all_r={ready_r,validb_r,dout_r}, all_d={ready_d,validb_d,dout_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_r),.valid_b(validb_r),.data_out(dout_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_d),.valid_b(validb_d),.data_out(dout_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b va=%b rb=%b di=%h ref=%b dut=%b",$time,rst_n,valid_a,ready_b,data_in,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;valid_a=0;ready_b=0;data_in=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1; ready_b=1;
        // full speed 12 values
        for(i=0;i<12;i=i+1) begin @(negedge clk); valid_a=1; data_in=i*13; end
        @(negedge clk); valid_a=0;
        repeat(4) @(negedge clk);
        // backpressure
        @(negedge clk); ready_b=0;
        for(i=0;i<10;i=i+1) begin @(negedge clk); valid_a=($urandom%2); data_in=$urandom; end
        @(negedge clk); ready_b=1;
        for(i=0;i<3000;i=i+1) begin @(negedge clk); valid_a=$urandom; ready_b=($urandom%3!=0); data_in=$urandom; if(i%600==0) rst_n=($urandom%8==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
