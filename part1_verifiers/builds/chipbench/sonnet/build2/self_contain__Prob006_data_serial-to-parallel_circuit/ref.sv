// Reference model: serial-to-parallel converter (1 bit -> 6 bit), valid/ready input, valid-only output.
module RefModule (
    input        clk,
    input        rst_n,
    input        valid_a,
    input        data_a,
    output reg   ready_a,
    output reg   valid_b,
    output reg [5:0] data_b
);
    reg [2:0] cnt;      // number of bits already collected in the current word (0..5)
    reg [4:0] sh;       // bits 0..4 of the word being collected

    // asynchronous active-low reset: everything (incl. a partial word) is cleared
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            cnt     <= 3'd0;
            sh      <= 5'd0;
        end else begin
            ready_a <= 1'b1;        // rises at the first edge after reset release, then stays high
            valid_b <= 1'b0;        // one-cycle pulse
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, sh};   // first bit in LSB, sixth (last) bit in MSB
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    sh[cnt] <= data_a;
                    cnt     <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
