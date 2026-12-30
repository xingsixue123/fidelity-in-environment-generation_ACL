module RefModule (
    input      clk,
    input      rst,     // active low, asynchronous
    input      data,
    output reg flag
);
    // Moore machine, flag is a combinational function of the current state only
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, nstate;

    always @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else      state <= nstate;
    end

    always @(*) begin
        case (state)
            S0: nstate = data ? S1 : S0;
            S1: nstate = data ? S2 : S1;
            S2: nstate = data ? S3 : S2;
            S3: nstate = data ? S4 : S3;
            S4: nstate = data ? S1 : S0;
            default: nstate = S0;
        endcase
    end

    always @(*) begin
        flag = (state == S4);
    end
endmodule
