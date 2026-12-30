module tb;
    logic clk=0,rst_n=0,valid_a=0,data_a=0;wire rready,rvalid,dready,dvalid;wire [5:0] rd,dd;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule r(.*,.ready_a(rready),.valid_b(rvalid),.data_b(rd));TopModule d(.*,.ready_a(dready),.valid_b(dvalid),.data_b(dd));
    initial begin
        #1;samples=samples+1;if({rready,rvalid,rd}!=={dready,dvalid,dd})errors=errors+1;
        for(i=0;i<2000;i=i+1)begin @(negedge clk);valid_a=$urandom;data_a=$urandom;if(i%347==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if({rready,rvalid,rd}!=={dready,dvalid,dd})errors=errors+1;end
    end
    initial begin wait(samples >= 2001); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
