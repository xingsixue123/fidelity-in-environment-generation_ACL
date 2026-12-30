module RefModule(input clk_fast,clk_slow,rst_n,data_in,output data_out);reg qfast,buff0,buff1,qslow;
always @(posedge clk_fast or negedge rst_n)if(!rst_n)qfast<=0;else if(data_in)qfast<=~qfast;
always @(posedge clk_slow or negedge rst_n)if(!rst_n)begin buff0<=0;buff1<=0;qslow<=0;end
else begin buff0<=qfast;buff1<=buff0;qslow<=buff1;end
assign data_out=buff1^qslow;endmodule
