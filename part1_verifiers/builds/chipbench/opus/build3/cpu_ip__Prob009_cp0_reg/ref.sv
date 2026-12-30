// Reference model: OpenMIPS-style CP0 register file.
// Writable Cause bits: IP[1:0] (9:8) are written by a Cause write. The specification does not list
// the other writable bits; WP (22), IV (23) (MIPS32 R1) and DC (27) (R2) become don't care ('x) once
// a Cause write tries to change them (until the next reset); all other Cause bits must be unaffected.
// data_o for read addresses other than 9,11,12,13,14,15,16 is not specified -> 'x.
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] REG_COUNT = 5'd9, REG_COMPARE = 5'd11, REG_STATUS = 5'd12, REG_CAUSE = 5'd13,
                     REG_EPC = 5'd14, REG_PRID = 5'd15, REG_CONFIG = 5'd16;

    task automatic take_exception(input [4:0] code, input bit always_epc);
        if (always_epc || status_o[1] == 1'b0) begin
            if (is_in_delayslot_i) begin
                epc_o     <= current_inst_addr_i - 32'd4;
                cause_o[31] <= 1'b1;
            end else begin
                epc_o     <= current_inst_addr_i;
                cause_o[31] <= 1'b0;
            end
        end
        status_o[1]  <= 1'b1;
        cause_o[6:2] <= code;
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'h0;
            compare_o   <= 32'h0;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'h0;
            epc_o       <= 32'h0;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'h0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    REG_COUNT:   count_o <= data_i;
                    REG_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    REG_STATUS:  status_o <= data_i;
                    REG_EPC:     epc_o <= data_i;
                    REG_CAUSE:   begin
                        cause_o[9:8] <= data_i[9:8];
                        // WP/IV (MIPS32 R1) and DC (R2) may or may not be writable: once a write
                        // tries to change one of them its value is unknown until the next reset
                        cause_o[22] <= (data_i[22] === cause_o[22]) ? cause_o[22] : 1'bx;
                        cause_o[23] <= (data_i[23] === cause_o[23]) ? cause_o[23] : 1'bx;
                        cause_o[27] <= (data_i[27] === cause_o[27]) ? cause_o[27] : 1'bx;
                    end
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h0000_0001: take_exception(5'd0, 1'b1);
                32'h0000_0008: take_exception(5'd8, 1'b0);
                32'h0000_000a: take_exception(5'd10, 1'b0);
                32'h0000_000d: take_exception(5'd13, 1'b0);
                32'h0000_000c: take_exception(5'd12, 1'b0);
                32'h0000_000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    always @(*) begin
        if (rst) data_o = 32'h0;
        else case (raddr_i)
            REG_COUNT:   data_o = count_o;
            REG_COMPARE: data_o = compare_o;
            REG_STATUS:  data_o = status_o;
            REG_CAUSE:   data_o = cause_o;
            REG_EPC:     data_o = epc_o;
            REG_PRID:    data_o = prid_o;
            REG_CONFIG:  data_o = config_o;
            default:     data_o = 32'hxxxx_xxxx;
        endcase
    end
endmodule
