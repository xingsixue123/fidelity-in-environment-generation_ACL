module RefModule(input clk,rst_n,pass_request,output logic[7:0]clock,
                 output logic red,yellow,green);
    typedef enum logic[1:0]{RED,GREEN,YELLOW}state_t;state_t state;
    logic[1:0]startup;logic red_enable,yellow_enable,green_enable;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin
            clock<=10;red<=0;yellow<=0;green<=0;red_enable<=0;yellow_enable<=0;green_enable<=0;
            startup<=3;state<=RED;
        end else begin
            red<=red_enable;yellow<=yellow_enable;green<=green_enable;
            red_enable<=(state==RED);yellow_enable<=(state==YELLOW);green_enable<=(state==GREEN);
            if(startup!=0)begin
                startup<=startup-1;
                if(startup==1)begin clock<=10;red<=1;red_enable<=1;end
                else clock<=clock-1;
            end else begin
                if(pass_request&&state==GREEN&&clock>10)clock<=10;
                else if(clock==1)case(state)
                    RED:clock<=10;GREEN:clock<=60;default:clock<=5;
                endcase else clock<=clock-1;
                if(clock==3)case(state)
                    RED:state<=GREEN;GREEN:state<=YELLOW;default:state<=RED;
                endcase
            end
        end
    end
endmodule
