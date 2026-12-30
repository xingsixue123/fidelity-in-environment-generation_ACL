// Reference: Moore FSM S0..S4 (table from the prompt); flag = (state == S4) combinationally.
// Async active-low reset to S0.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] st, nx;
    always @(posedge clk or negedge rst) begin
        if (!rst) st <= S0;
        else      st <= nx;
    end
    always @(*) begin
        case (st)
            S0:      nx = data ? S1 : S0;
            S1:      nx = data ? S2 : S1;
            S2:      nx = data ? S3 : S2;
            S3:      nx = data ? S4 : S3;
            S4:      nx = data ? S1 : S0;
            default: nx = S0;
        endcase
        flag = (st == S4);
    end
endmodule
