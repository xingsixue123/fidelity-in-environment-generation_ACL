module RefModule(input clk,rst,data,output reg flag);
    reg [3:0] history;
    always @(posedge clk or negedge rst)begin
        if(!rst)begin history<=0;flag<=0;end
        else begin history<={history[2:0],data};flag<=(history==4'b1011);end
    end
endmodule
