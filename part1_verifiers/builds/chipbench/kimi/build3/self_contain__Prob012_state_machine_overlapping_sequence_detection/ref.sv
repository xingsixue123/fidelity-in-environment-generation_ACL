module RefModule(input clk,rst,data,output logic flag);
    typedef enum logic[2:0]{S0,S1,S2,S3,S4} state_t;state_t state;
    always @(posedge clk or negedge rst)begin
        if(!rst)begin state<=S0;flag<=0;end
        else begin
            flag<=(state==S4);
            case(state)
                S0:state<=data?S1:S0;S1:state<=data?S1:S2;
                S2:state<=data?S3:S0;S3:state<=data?S4:S2;
                default:state<=data?S1:S2;
            endcase
        end
    end
endmodule
