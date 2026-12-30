module RefModule(input clk,rst_n,data,data_valid,output logic match);
    typedef enum logic[2:0]{S0,S1,S2,S3,ACCEPT} state_t;state_t state;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)state<=S0;
        else if(data_valid)case(state)
            S0:state<=data?S0:S1;
            S1:state<=data?S2:S1;
            S2:state<=data?S3:S1;
            S3:state<=data?S0:ACCEPT;
            default:state<=S0;
        endcase else if(state==ACCEPT)state<=S0;
    end
    always_comb match=rst_n&&(state==ACCEPT);
endmodule
