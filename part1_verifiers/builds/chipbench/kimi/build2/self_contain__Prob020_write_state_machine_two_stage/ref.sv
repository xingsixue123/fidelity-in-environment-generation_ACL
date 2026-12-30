module RefModule(input logic clk,rst,data,output logic flag);
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst)begin
        if(!rst)state<=0;
        else case(state)
            0:state<=data?1:0;
            1:state<=data?2:1;
            2:state<=data?3:2;
            3:state<=data?4:3;
            default:state<=data?1:0;
        endcase
    end
    always_comb begin flag=0;if(rst&&state==4)flag=1;end
endmodule
