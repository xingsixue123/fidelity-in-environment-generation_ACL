`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_a,data_a; wire ready_r,ready_d,validb_r,validb_d; wire [5:0] db_r,db_d;
    wire [7:0] all_r={ready_r,validb_r,db_r}, all_d={ready_d,validb_d,db_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_r),.valid_b(validb_r),.data_b(db_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_d),.valid_b(validb_d),.data_b(db_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b va=%b da=%b ref=%b dut=%b",$time,rst_n,valid_a,data_a,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;valid_a=0;data_a=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        // explicit 6 bits: first bit LSB, last MSB
        for(i=0;i<6;i=i+1) begin @(negedge clk); valid_a=1; data_a=((i*7+3)%2); end
        @(negedge clk); valid_a=0;
        repeat(4) @(negedge clk);
        for(i=0;i<3000;i=i+1) begin @(negedge clk); valid_a=($urandom%3!=0); data_a=$urandom; if(i%600==0) rst_n=($urandom%8==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
