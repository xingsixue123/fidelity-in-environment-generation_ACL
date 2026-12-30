module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);
    // Groups of six bits. Pk = first k bits of the group equal the first k bits of 011100,
    // Dk = k bits consumed and already diverged. M / N = sixth bit consumed (match / no match);
    // from S0, M and N the next bit is the first bit of the next group.
    localparam [3:0] S0 = 0, P1 = 1, P2 = 2, P3 = 3, P4 = 4, P5 = 5,
                     D1 = 6, D2 = 7, D3 = 8, D4 = 9, D5 = 10, M = 11, N = 12;
    reg [3:0] state, next;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else        state <= next;
    end

    always @(*) begin
        case (state)
            S0, M, N: next = data ? D1 : P1;
            P1:       next = data ? P2 : D2;
            P2:       next = data ? P3 : D3;
            P3:       next = data ? P4 : D4;
            P4:       next = data ? D5 : P5;
            P5:       next = data ? N  : M;
            D1:       next = D2;
            D2:       next = D3;
            D3:       next = D4;
            D4:       next = D5;
            D5:       next = N;
            default:  next = S0;
        endcase
    end

    always @(*) begin
        if (!rst_n) begin
            match     = 1'b0;
            not_match = 1'b0;
        end else begin
            match     = (state == M);
            not_match = (state == N);
        end
    end
endmodule
