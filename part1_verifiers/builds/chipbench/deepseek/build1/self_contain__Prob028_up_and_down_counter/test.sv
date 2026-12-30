`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,mode; wire [3:0] number_r,number_d; wire zero_r,zero_d;
    wire [4:0] all_r={zero_r,number_r}, all_d={zero_d,number_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_r),.zero(zero_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_d),.zero(zero_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b mode=%b ref=%b dut=%b",$time,rst_n,mode,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;mode=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(40) @(negedge clk);
        @(negedge clk); mode=1; repeat(35) @(negedge clk);
        @(negedge clk); mode=0; repeat(35) @(negedge clk);
        for(i=0;i<400;i=i+1) begin @(negedge clk); mode=$urandom; if(i%90==0) rst_n=($urandom%6==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
