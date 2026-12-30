module RefModule(input clk,rst_n,pass_request,output reg[7:0]clock,output reg red,yellow,green);
    localparam RED=0,GREEN=1,YELLOW=2;
    reg[1:0]state;
    reg[1:0]enable_state;
    reg[1:0]startup;
    reg[7:0]count;
    reg red_enable,yellow_enable,green_enable;
    reg red_pipe,yellow_pipe,green_pipe;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin
            state<=RED;enable_state<=RED;startup<=0;count<=10;clock<=10;
            red_enable<=0;yellow_enable<=0;green_enable<=0;
            red_pipe<=0;yellow_pipe<=0;green_pipe<=0;red<=0;yellow<=0;green<=0;
        end else if(startup<2)begin
            startup<=startup+1;clock<=9-startup;count<=count-1;
            enable_state<=RED;
            red_enable<=1;red_pipe<=red_enable;red<=red_pipe;
            yellow_enable<=0;green_enable<=0;yellow_pipe<=0;green_pipe<=0;yellow<=0;green<=0;
        end else if(startup==2)begin
            startup<=3;clock<=10;count<=10;
            enable_state<=RED;
            red_pipe<=red_enable;red<=red_pipe;yellow<=0;green<=0;
            red_enable<=1;yellow_enable<=0;green_enable<=0;yellow_pipe<=0;green_pipe<=0;
        end else begin
            red_pipe<=red_enable;yellow_pipe<=yellow_enable;green_pipe<=green_enable;
            red<=red_pipe;yellow<=yellow_pipe;green<=green_pipe;
            if(state==GREEN&&pass_request&&count>10)begin count<=10;clock<=10;end
            else if(count==3)begin
                case(state)
                    RED:begin state<=GREEN;count<=60;clock<=60;end
                    GREEN:begin state<=YELLOW;count<=5;clock<=5;end
                    default:begin state<=RED;count<=10;clock<=10;end
                endcase
            end else begin count<=count-1;clock<=count-1;end
            red_enable<=(enable_state==RED);green_enable<=(enable_state==GREEN);yellow_enable<=(enable_state==YELLOW);
            enable_state<=state;
        end
    end
endmodule
