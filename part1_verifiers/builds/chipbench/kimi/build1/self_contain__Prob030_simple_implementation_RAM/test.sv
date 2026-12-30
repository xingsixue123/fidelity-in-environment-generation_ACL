module tb;
    logic clk=0,rst_n=0,read_en=0,write_en=0;logic [7:0] read_addr=0,write_addr=0;logic [3:0] write_data=0;wire [3:0] r,d;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule x(.*,.read_data(r));TopModule y(.*,.read_data(d));
    initial for(i=0;i<1800;i=i+1)begin @(negedge clk);read_en=$urandom;write_en=$urandom;read_addr=$urandom;write_addr=$urandom;write_data=$urandom;if(i%271==0)rst_n=0;else rst_n=1;#1;samples=samples+1;if(r!==d)errors=errors+1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 3600); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
