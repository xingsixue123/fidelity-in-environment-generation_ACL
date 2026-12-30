module TopModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
);
    // S0: no prefix, S1: "0", S2: "01", S3: "011", S4: "0110" (accept)
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;

    reg [2:0] state, next_state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= S0;
        else
            state <= next_state;
    end

    always @(*) begin
        next_state = state;
        case (state)
            S0: if (data_valid) next_state = data ? S0 : S1;
            S1: if (data_valid) next_state = data ? S2 : S1;
            S2: if (data_valid) next_state = data ? S3 : S1;
            S3: if (data_valid) next_state = data ? S0 : S4;
            S4: begin
                // accept cycle: an invalid cycle restarts detection
                if (!data_valid)
                    next_state = S0;
                else
                    next_state = data ? S0 : S1;
            end
            default: next_state = S0;
        endcase
    end

    // Moore output: high only in the accept state
    assign match = rst_n && (state == S4);
endmodule
