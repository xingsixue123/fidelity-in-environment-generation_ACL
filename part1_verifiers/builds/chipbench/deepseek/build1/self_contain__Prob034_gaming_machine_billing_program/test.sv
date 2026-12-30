`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set,boost; reg [9:0] money;
    wire [9:0] rem_r,rem_d; wire yel_r,red_r,yel_d,red_d;
    wire [11:0] all_r={rem_r,yel_r,red_r}, all_d={rem_d,yel_d,red_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rem_r),.yellow(yel_r),.red(red_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rem_d),.yellow(yel_d),.red(red_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b set=%b boost=%b money=%0d ref=%b dut=%b",$time,rst_n,set,boost,money,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;set=0;boost=0;money=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        // charge some money
        @(negedge clk); set=1; money=10'd50;
        @(negedge clk); set=0; money=0;
        repeat(40) @(negedge clk);
        // boost mode
        @(negedge clk); boost=1;
        repeat(20) @(negedge clk);
        // recharge during boost
        @(negedge clk); set=1; money=10'd5;
        @(negedge clk); set=0; money=0;
        repeat(15) @(negedge clk);
        @(negedge clk); boost=0;
        repeat(30) @(negedge clk);
        // recharge at low balance
        @(negedge clk); set=1; money=10'd100;
        @(negedge clk); set=0; money=0;
        repeat(150) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin @(negedge clk); money=$urandom; set=($urandom%8==0); boost=$urandom; if(i%400==0) rst_n=($urandom%10==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
