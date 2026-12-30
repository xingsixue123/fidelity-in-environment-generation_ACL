// Reference model: accumulate every 4 input bytes (valid/ready on both sides, no bubbles).
//  ready_a = !(valid_b && !ready_b)  (combinational in ready_b)
//  data_out = running sum (registered; the first input of each group restarts the sum)
//  valid_b is raised after the 4th accepted input and held until the output handshake (valid_b && ready_b).
// Reset (active low) is modelled asynchronous here; the testbench accepts a synchronous reset as well.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] data_in,
    input        valid_a,
    input        ready_b,
    output       ready_a,
    output reg   valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;                         // accepted inputs of the current group (0..3)

    assign ready_a = ~valid_b | ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b)
                valid_b <= 1'b0;                              // output accepted
            if (valid_a && ready_a) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in}  // first input restarts the sum
                                          : data_out + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
                if (cnt == 2'd3)
                    valid_b <= 1'b1;                          // 4th input: result valid next cycle
            end
        end
    end
endmodule
