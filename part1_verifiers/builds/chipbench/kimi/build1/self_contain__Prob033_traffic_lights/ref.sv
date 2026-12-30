module RefModule(input logic clk,rst_n,pass_request,output logic [7:0] clock,output logic red,yellow,green);
    logic [1:0] state,enable_state;logic [1:0] startup;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin state<=3;enable_state<=3;{red,yellow,green}<=0;clock<=10;startup<=0;end else begin
            enable_state<=state;{red,yellow,green}<=(enable_state==0)?3'b100:(enable_state==1)?3'b001:(enable_state==2)?3'b010:3'b000;
            if(startup==0)state<=0;
            if(startup!=3)begin startup<=startup+1'b1;if(startup==0)clock<=9;else if(startup==1)clock<=8;else clock<=10;end
            else if(clock==1)clock<=(state==0)?10:(state==1)?60:5;
            else if(state==1&&pass_request&&clock>10)clock<=10;else clock<=clock-1'b1;
            if(startup==3&&clock==3)state<=(state==0)?1:(state==1)?2:0;
        end
    end
endmodule
