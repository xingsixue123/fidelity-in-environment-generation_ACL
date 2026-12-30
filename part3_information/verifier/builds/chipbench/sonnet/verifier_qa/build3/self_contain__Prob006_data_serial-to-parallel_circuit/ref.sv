module RefModule (
    input        clk,
    input        rst_n,
    input        valid_a,
    input        data_a,
    output reg   ready_a,
    output reg   valid_b,
    output reg [5:0] data_b
);
    // ready_a is a register: 0 during reset, 1 from the first clock edge after reset release on.
    // A bit is received at an edge where valid_a=1 and ready_a (pre-edge value) = 1.
    // The 6th received bit updates data_b (first bit in bit 0) and raises valid_b for exactly one cycle.
    reg [2:0] cnt;
    reg [4:0] sr;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'b0;
            cnt     <= 3'd0;
            sr      <= 5'b0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, sr};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    sr  <= {data_a, sr[4:1]};
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
