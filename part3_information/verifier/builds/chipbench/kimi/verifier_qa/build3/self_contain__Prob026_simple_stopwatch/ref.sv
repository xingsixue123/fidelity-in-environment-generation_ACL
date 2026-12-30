module RefModule(input clk,rst_n,output reg [5:0] second,minute);
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin second<=0;minute<=0;end
        else if(minute<60)begin
            if(second==60)begin second<=1;minute<=minute+1;end
            else second<=second+1;
        end
    end
endmodule
