`timescale 1ns/1ps
module tb;
    reg clk=0,rst=1,signed_div_i=0,start_i=0,annul_i=0;
    reg[31:0]opdata1_i=0,opdata2_i=0;
    wire[63:0]rr,dr;wire rready,dready;
    integer errors=0,samples=0,i,j;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(rr),.ready_o(rready));
    TopModule d(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(dr),.ready_o(dready));
    always @(posedge clk or negedge clk)begin #1;samples=samples+1;if({rr,rready}!==({rr,rready}^{dr,dready}^{rr,rready}))errors=errors+1;end
    task transaction(input sg,input[31:0]a,input[31:0]b,input integer annul_at,input integer drop_at);
        begin
            @(negedge clk);signed_div_i=sg;opdata1_i=a;opdata2_i=b;start_i=1;annul_i=0;
            for(j=1;j<=40;j=j+1)begin
                @(negedge clk);
                if(j>1)begin opdata1_i=$urandom;opdata2_i=$urandom;end
                annul_i=(j==annul_at);
                if(j==drop_at)start_i=0;
                if(j==annul_at+1)begin start_i=0;annul_i=0;end
            end
            @(negedge clk);start_i=0;annul_i=0;
        end
    endtask
    initial begin
        repeat(3)@(negedge clk);rst=0;
        transaction(0,100,7,0,0);
        transaction(1,-100,7,0,0);
        transaction(1,100,-7,0,0);
        transaction(1,-100,-7,0,0);
        transaction(0,32'hffffffff,3,0,0);
        transaction(0,123,0,0,0);
        transaction(1,-50,0,0,0);
        transaction(0,32'h87654321,17,12,0);
        transaction(1,32'h80000000,3,0,34);
        for(i=0;i<40;i=i+1)transaction($urandom,$urandom,$urandom,0,0);
        for(i=0;i<2000;i=i+1)begin
            @(negedge clk);signed_div_i=$urandom;opdata1_i=$urandom;opdata2_i=$urandom;start_i=$urandom_range(0,3)!=0;annul_i=0;
        end
        #2 $finish;
    end
    initial begin #120000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
