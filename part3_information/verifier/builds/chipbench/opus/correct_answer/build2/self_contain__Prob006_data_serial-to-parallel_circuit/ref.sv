module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       valid_a,
    input  wire       data_a,
    output reg        ready_a,
    output reg        valid_b,
    output reg  [5:0] data_b
);
    reg [4:0] buf5;   // bits received so far in the current word (bit i = i-th received bit)
    reg [2:0] n;      // number of bits received in the current word (0..5)

    wire take = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            buf5    <= 5'd0;
            n       <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= take && (n == 3'd5);
            if (take) begin
                if (n == 3'd5) begin
                    data_b <= {data_a, buf5};
                    n      <= 3'd0;
                end else begin
                    buf5[n] <= data_a;
                    n       <= n + 3'd1;
                end
            end
        end
    end
endmodule
