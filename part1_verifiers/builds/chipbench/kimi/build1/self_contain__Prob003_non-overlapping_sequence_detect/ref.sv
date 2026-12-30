module RefModule(input logic clk,rst_n,data,output logic match,not_match);
    logic [2:0] count;logic [1:0] state;logic [4:0] prefix;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin count<=0;state<=0;prefix<=0;end else if(state!=0)begin state<=0;count<=1;prefix<={4'b0,data};end
        else if(count==5)begin state<=({prefix,data}==6'b011100)?1:2;count<=0;prefix<=0;end
        else begin prefix<={prefix[3:0],data};count<=count+1'b1;end
    end
    always_comb begin match=rst_n&&(state==1);not_match=rst_n&&(state==2);end
endmodule
