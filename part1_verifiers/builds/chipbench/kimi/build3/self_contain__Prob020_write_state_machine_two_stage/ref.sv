module RefModule(input clk,rst,data,output logic flag);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4;
    logic[2:0]state,next_state;
    always_comb begin next_state=S0;case(state)
        S0:next_state=data?S1:S0;S1:next_state=data?S2:S1;
        S2:next_state=data?S3:S2;S3:next_state=data?S4:S3;
        default:next_state=data?S1:S0;
    endcase end
    always @(posedge clk or negedge rst)if(!rst)state<=S0;else state<=next_state;
    always_comb flag=rst&&(state==S4);
endmodule
