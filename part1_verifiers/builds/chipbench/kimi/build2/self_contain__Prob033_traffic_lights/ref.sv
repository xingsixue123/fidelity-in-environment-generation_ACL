module RefModule(input logic clk,rst_n,pass_request,output logic [7:0] clock,output logic red,yellow,green);
    localparam RED=0,GREEN=1,YELLOW=2;logic [1:0] state;logic [7:0] count;logic [1:0] startup;logic red_enable,yellow_enable,green_enable;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin state<=RED;count<=10;startup<=0;red_enable<=0;yellow_enable<=0;green_enable<=0;red<=0;yellow<=0;green<=0;end
        else begin
            red<=red_enable;yellow<=yellow_enable;green<=green_enable;
            if(startup<3)begin
                startup<=startup+1'b1;
                if(startup<2)count<=count-1'b1;else count<=10;
                if(startup==1)red_enable<=1;
            end
            else begin
                red_enable<=(state==RED);green_enable<=(state==GREEN);yellow_enable<=(state==YELLOW);
                if(state==GREEN&&pass_request&&count>10)count<=10;
                else if(count==3)begin
                    case(state)RED:begin state<=GREEN;count<=60;end GREEN:begin state<=YELLOW;count<=5;end default:begin state<=RED;count<=10;end endcase
                end else count<=count-1'b1;
            end
        end
    end
    always_comb clock=count;
endmodule
