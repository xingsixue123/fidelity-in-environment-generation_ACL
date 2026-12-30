module RefModule(
    input clk,
    input rst_n,
    input data,
    input data_valid,
    output match
);
    localparam S0=0,S1=1,S2=2,S3=3,ACC=4;
    reg [2:0] state, next;
    always @(*) begin
        next = state;
        case (state)
            S0: if (data_valid) next = data ? S0 : S1;
            S1: if (data_valid) next = data ? S2 : S1;
            S2: if (data_valid) next = data ? S3 : S1;
            S3: if (data_valid) next = data ? S0 : ACC;
            ACC: begin
                if (data_valid) next = data ? S0 : S1;
                else next = S0;
            end
            default: next = S0;
        endcase
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else state <= next;
    end
    assign match = rst_n && (state == ACC);
endmodule
