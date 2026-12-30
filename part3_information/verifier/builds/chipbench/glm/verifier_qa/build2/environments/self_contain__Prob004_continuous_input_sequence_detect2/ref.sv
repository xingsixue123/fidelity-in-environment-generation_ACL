module RefModule(input clk, input rst_n, input data, input data_valid, output reg match);
localparam S0=3'd0,S1=3'd1,S2=3'd2,S3=3'd3,ACC=3'd4;
reg [2:0] state;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin state <= S0; match <= 1'b0; end
    else begin
        match <= (state == ACC);
        if (state == ACC && !data_valid) state <= S0;
        else if (data_valid) case (state)
            S0: state <= data ? S0 : S1;
            S1: state <= data ? S2 : S1;
            S2: state <= data ? S3 : S1;
            S3: state <= data ? S0 : ACC;
            default: state <= data ? S0 : S1;
        endcase
    end
end
endmodule
