module RefModule(
    input clk, rst, signed_div_i, start_i, annul_i,
    input [31:0] opdata1_i, opdata2_i,
    output logic [63:0] result_o,
    output logic ready_o
);
    logic [5:0] cnt;
    logic [31:0] quotient, remainder, dividend, divisor;
    logic signed_mode, active, sign_q, sign_r;
    always_ff @(posedge clk) begin
        if (rst) begin
            active <= 0; ready_o <= 0; result_o <= 0; cnt <= 0;
        end else if (annul_i) begin
            active <= 0; ready_o <= 0; result_o <= 0;
        end else if (!active) begin
            if (start_i) begin
                active <= 1; cnt <= 0; ready_o <= 0; result_o <= 0;
                signed_mode <= signed_div_i;
                dividend <= opdata1_i; divisor <= opdata2_i;
                sign_q <= signed_div_i && (opdata1_i[31] != opdata2_i[31]);
                sign_r <= signed_div_i && opdata1_i[31];
            end
        end else if (start_i) begin
            if (divisor == 0) begin
                if (cnt == 1) begin active <= 0; ready_o <= 1; result_o <= 0; end
                cnt <= cnt + 1;
            end else begin
                cnt <= cnt + 1;
                if (cnt == 33) begin
                    logic [32:0] mag1, mag2, uq, ur;
                    mag1 = (signed_mode && dividend[31]) ? (~dividend + 1) : {1'b0, dividend};
                    mag2 = (signed_mode && divisor[31]) ? (~divisor + 1) : {1'b0, divisor};
                    uq = mag1 / mag2;
                    ur = mag1 % mag2;
                    active <= 0; ready_o <= 1;
                    quotient <= sign_q ? -uq : uq;
                    remainder <= sign_r ? -ur : ur;
                end
            end
        end else begin
            active <= 0; ready_o <= 0; result_o <= 0;
        end
    end
    always_comb if (ready_o) result_o = {remainder, quotient}; else result_o = 0;
endmodule
