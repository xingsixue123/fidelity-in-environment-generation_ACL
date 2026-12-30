module RefModule(input clk_in,rst,output clk_out7);
    logic[2:0]counter;logic clkp,clkn;
    always @(posedge clk_in or negedge rst)begin
        if(!rst)begin counter<=0;clkp<=0;end
        else begin
            counter<=(counter==6)?0:counter+1;
            if(counter==3)clkp<=1;else if(counter==6)clkp<=0;
        end
    end
    always @(negedge clk_in or negedge rst)begin
        if(!rst)clkn<=0;
        else if(counter==3)clkn<=1;else if(counter==6)clkn<=0;
    end
    assign clk_out7=clkp|clkn;
endmodule
