module RefModule(
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output reg match
);
    localparam [2:0] S0=3'd0,S1=3'd1,S2=3'd2,S3=3'd3,SA=3'd4;
    reg [2:0] state;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else if (state==SA) begin
            if (!data_valid) state <= S0;
            else state <= data ? S0 : S1;
        end else if (data_valid) begin
            case (state)
                S0: state <= data ? S0 : S1;
                S1: state <= data ? S2 : S1;
                S2: state <= data ? S3 : S1;
                S3: state <= data ? S0 : SA;
                default: state <= S0;
            endcase
        end
    end
    always @(*) begin
        match = (rst_n && state==SA);
    end
endmodule
