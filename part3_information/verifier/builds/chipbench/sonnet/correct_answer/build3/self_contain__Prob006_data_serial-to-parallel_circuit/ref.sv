// Reference model: serial-to-parallel converter (1 bit -> 6 bits), valid-ready input, valid-only output,
// registered outputs, active-low asynchronous reset.
//   ready_a : register, 0 during reset, set at the first clock edge after reset release, then stays 1
//   a bit is received at a clock edge iff valid_a && ready_a (ready_a as seen before the edge)
//   the sixth received bit updates data_b (first received bit in bit 0) and raises valid_b for one cycle
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [2:0] nrx;       // bits received in the current word (0..5)
    reg [4:0] part;      // bits received so far, part[i] = (i+1)-th received bit

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            nrx     <= 3'd0;
            part    <= 5'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (nrx == 3'd5) begin
                    data_b  <= {data_a, part};
                    valid_b <= 1'b1;
                    nrx     <= 3'd0;
                end else begin
                    part[nrx[2:0]] <= data_a;
                    nrx <= nrx + 3'd1;
                end
            end
        end
    end
endmodule
