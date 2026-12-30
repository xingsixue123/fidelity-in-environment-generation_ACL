module tb;
    logic clk=0,rst_n=0;logic [7:0] a=0,b=0,c=0;wire [7:0] r,d;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule x(.*,.d(r));TopModule y(.*,.d(d));
    task check;begin #1;samples=samples+1;if(r!==d)errors=errors+1;end endtask
    initial begin
        check();repeat(2)begin @(posedge clk);check();end
        for(i=0;i<500;i=i+1)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;if(i%127==0)rst_n=0;else rst_n=1;@(posedge clk);check();end
        @(negedge clk);a=9;b=9;c=9;rst_n=1;@(posedge clk);check();
    end
    initial begin wait(samples >= 504); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
