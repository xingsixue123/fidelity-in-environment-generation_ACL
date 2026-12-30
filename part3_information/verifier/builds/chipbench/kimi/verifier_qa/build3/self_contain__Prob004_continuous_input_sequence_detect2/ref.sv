module RefModule(input clk,rst_n,data,data_valid,output match);
    localparam S0=0,S1=1,S2=2,S3=3,SA=4;
    reg [2:0] state;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)state<=S0;
        else if(!data_valid)state<=S0;
        else case(state)
            S0:state<=data?S0:S1;
            S1:state<=data?S2:S1;
            S2:state<=data?S3:S1;
            S3:state<=data?S0:SA;
            SA:state<=data?S0:S1;
            default:state<=S0;
        endcase
    end
    assign match=rst_n&&(state==SA);
endmodule
