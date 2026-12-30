`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,signed_div,start,annul; reg [31:0] op1,op2; wire [63:0] rr,rd; wire qr,qd;
    integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div),.opdata1_i(op1),.opdata2_i(op2),.start_i(start),.annul_i(annul),.result_o(rr),.ready_o(qr));
    TopModule d(.clk(clk),.rst(rst),.signed_div_i(signed_div),.opdata1_i(op1),.opdata2_i(op2),.start_i(start),.annul_i(annul),.result_o(rd),.ready_o(qd));
    task chk; begin
        samples=samples+1;
        if(qr !== (qr ^ qd ^ qr)) begin if(errors==0) $display("ready mismatch at %0t ref=%b dut=%b",$time,qr,qd); errors=errors+1; end
        if(rr !== (rr ^ rd ^ rr)) begin if(errors==0) $display("result mismatch at %0t ref=%h dut=%h",$time,rr,rd); errors=errors+1; end
    end endtask
    task wait_ready; begin
        @(posedge clk); #1;
        while(qr !== 1'b1) begin @(posedge clk); #1; end
    end endtask
    initial begin
        rst=1; signed_div=0; op1=0; op2=1; start=0; annul=0;
        repeat(3) @(negedge clk);
        rst=0;
        // unsigned 100 / 7
        @(negedge clk); signed_div=0; op1=100; op2=7; start=1; annul=0;
        wait_ready;
        repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0;
        @(posedge clk); #1;
        @(negedge clk);
        // signed -100 / 7
        signed_div=1; op1=32'hFFFFFF9C; op2=7; start=1;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // signed 100 / -7
        signed_div=1; op1=100; op2=32'hFFFFFFF9; start=1;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // signed -100 / -7
        signed_div=1; op1=32'hFFFFFF9C; op2=32'hFFFFFFF9; start=1;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // divide by zero
        signed_div=0; op1=5; op2=0; start=1;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // start dropped mid-computation -> result discarded
        signed_div=0; op1=100; op2=7; start=1; annul=0;
        repeat(5) @(posedge clk); #1;
        @(negedge clk); start=0;
        repeat(40) @(posedge clk); #1;
        @(negedge clk); start=1; op1=50; op2=5;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // annul mid-computation
        signed_div=0; op1=100; op2=7; start=1; annul=0;
        repeat(10) @(posedge clk); #1;
        @(negedge clk); annul=1;
        @(posedge clk); #1;
        @(negedge clk); annul=0; op1=50; op2=5;
        wait_ready; repeat(2) @(posedge clk); #1;
        @(negedge clk); start=0; @(posedge clk); #1; @(negedge clk);
        // random traffic
        for(i=0;i<1200;i=i+1) begin
            @(negedge clk);
            signed_div=$urandom&1;
            op1=$urandom; op2=$urandom;
            start=(($urandom%10)<8);
            annul=(($urandom%50)==0);
            @(posedge clk); #1; chk;
        end
        @(negedge clk); start=0; annul=0;
        @(posedge clk); #1; chk;
        $finish;
    end
    always @(posedge clk) #1 chk;
    initial begin #2000000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
