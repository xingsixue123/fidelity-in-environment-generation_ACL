module RefModule(input logic clk_in,rst,output logic clk_out7);
    logic [2:0] count;logic clkp,clkn;
    always_ff @(posedge clk_in or negedge rst)begin if(!rst)count<=0;else count<=(count==6)?0:count+1'b1;end
    always_ff @(posedge clk_in or negedge rst)begin if(!rst)clkp<=0;else if(count==3)clkp<=1;else if(count==6)clkp<=0;end
    always_ff @(negedge clk_in or negedge rst)begin if(!rst)clkn<=0;else if(count==3)clkn<=1;else if(count==6)clkn<=0;end
    always_comb clk_out7=clkp|clkn;
endmodule
