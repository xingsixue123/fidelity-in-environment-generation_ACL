module tb;
    logic clk=0,rst_n=0,valid_in=0;logic [23:0] data_in=0;wire rv,dv;wire [127:0] rd,dd;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule r(.*,.valid_out(rv),.data_out(rd));TopModule d(.*,.valid_out(dv),.data_out(dd));
    initial begin
        for(i=0;i<1200;i=i+1)begin @(negedge clk);valid_in=($urandom%4)!=0;data_in=$urandom;if(i%277==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if({rv,rd}!=={dv,dd})errors=errors+1;end
    end
    initial begin wait(samples >= 1200); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
