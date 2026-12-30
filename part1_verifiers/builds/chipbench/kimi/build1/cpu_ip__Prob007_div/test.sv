module tb;
    logic clk=0,rst=1,signed_div_i=0,start_i=0,annul_i=0;logic [31:0] opdata1_i=0,opdata2_i=1;
    wire [63:0] rr,dr;wire rq,dq;integer errors=0,samples=0,i,n;
    always #5 clk=~clk;
    RefModule r(.*,.result_o(rr),.ready_o(rq));TopModule d(.*,.result_o(dr),.ready_o(dq));
    task check;begin @(posedge clk);#1;samples=samples+1;if({rr,rq}!=={dr,dq})errors=errors+1;end endtask
    initial begin
        check();check();@(negedge clk);rst=0;
        for(i=0;i<45;i=i+1)begin
            opdata1_i=$urandom;opdata2_i=$urandom;signed_div_i=i[0];start_i=1;
            if(i==0)opdata2_i=0;if(i==1)begin opdata1_i=32'h80000000;opdata2_i=32'hffffffff;end
            check();
            for(n=0;n<35;n=n+1)begin check();if(rq&&dq)n=35;end
            @(negedge clk);start_i=0;check();
        end
        for(i=0;i<5;i=i+1)begin
            @(negedge clk);opdata1_i=$urandom;opdata2_i=32'd17;start_i=1;signed_div_i=0;check();
            repeat(4+i)check();@(negedge clk);annul_i=1;check();@(negedge clk);annul_i=0;start_i=0;check();
        end
        @(negedge clk);opdata1_i=100;opdata2_i=7;start_i=1;signed_div_i=0;check();repeat(20)check();
        @(negedge clk);start_i=0;repeat(15)check();
        #2 $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
