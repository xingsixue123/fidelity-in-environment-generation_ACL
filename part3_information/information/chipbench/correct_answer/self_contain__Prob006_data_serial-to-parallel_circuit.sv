module TopModule(
    input         clk,
    input         rst_n,
    input         valid_a,
    input         data_a,
    output reg    ready_a,
    output reg    valid_b,
    output reg [5:0] data_b
);
    reg [5:0] sh;     // shift register, newest bit enters at the top
    reg [2:0] cnt;    // number of bits received in the current word

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            sh      <= 6'd0;
            cnt     <= 3'd0;
        end
        else begin
            ready_a <= 1'b1;          // high from the first edge after reset release
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                sh <= {data_a, sh[5:1]};
                if (cnt == 3'd5) begin
                    // sixth bit: first bit is in bit 0, last bit in bit 5
                    data_b  <= {data_a, sh[5:1]};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end
                else
                    cnt <= cnt + 3'd1;
            end
        end
    end
endmodule
